// The three What If rigs share joint space. Angles project features onto a round head.
const leads9=["Yellow hoodie","Teal investigator","Dark hoodie"];
const rigNames=[...leads9,"Arya"];
const cast9=spec=>rigNames.includes(spec?.name);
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
// V11: keep the hat silhouette continuous through a turn. Only the badge
// rotates with the forehead, so the brim never obscures the eyebrows.
function cap11(front,side){
  const ink="#11172d";
  path("M-59 -17 Q-61 -67 -13 -69 Q41 -77 58 -24 Q18 -48 -59 -17Z",
       satin9(-58,-45,56,-56,["#075067","#13b8b4","#42e9cc","#098c99","#063f5c"]),ink,2);
  path("M-47 -40 Q-36 -62 -9 -63 Q-32 -57 -47 -40Z","#d7fff4",null);
  path("M-58 -30 Q-8 -51 57 -34 Q65 -30 60 -17 Q6 -36 -59 -12 Q-66 -19 -58 -30Z",
       satin9(-59,-20,60,-27,["#103850","#087687","#13a3a5","#09465d"]),ink,2);
  path("M-54 -28 Q-8 -46 54 -32",null,"#80f7db",1.4);
  if(front>.08)pose(52*side,-34+9*side*side,-.09+.24*side,()=>{
    c.scale(front,1);
    path("M-9 -9 H10 L9 7 L0 11 L-9 7Z","#ffca22",ink,1.6);
    path("M-7 -1 H-3 L0 -6 L3 -1 H7 L4 4 H-4Z","#074859",null);
  });
}
function face9(spec,t,m,v,a,act={}){
  const dark=spec.name===leads9[2], scout=spec.name===leads9[1];
  const yaw=act.yaw??angle9(act.view,a,0),front=cos(yaw),side=sin(yaw);
  const white="#fff1d9",face=spec.name==="Arya"?volume9(-31,-42,78,"#49484b","#242429","#101017"):volume9(-31,-42,72,"#55484b","#33292e","#21191e");
  if(dark){
    path("M-79 10 Q-76 -64 -10 -88 Q0 -93 13 -86 Q70 -65 80 12 Q83 41 0 66 Q-77 48 -79 10Z",gradient9("#473d6f","#18152d"),null);
    if(front>-.55)path("M-73 20 Q-43 -29 0 -66 Q53 -24 74 21 Q69 44 0 62 Q-65 41 -73 20Z",gradient9("#300e26","#c32036"),null);
    for(let i=0;i<7;i++){
      const y=-56+i*16,x=59+11*sin(t*7+i*23);
      rect(x,y,6+4*sin(t*6+i),2,0,"#ed2145");rect(x+14,y-4,4,2,0,"#a81436");
    }
  }
  if(!dark||front>-.55)dot(0,0,60,face);
  if(dark && act.yaw!==undefined)for(let i=0;i<5;i++){
    const x=50+9*sin(t*4+i*12);
    rect(x,71+i*18,6+3*cos(t*5+i),2,0,"#f12941");
  }
  if(dark && front<=-.55)path("M0 -86 Q-14 -29 0 53",null,"#30274c",2);
  if(scout){
    limb9(-56,-22,54,-34,10,["#47231a","#a16c38","#542c19"]);
    if(front>-.22)for(const d of [-1,1]){
      const x=side*39+d*22*Math.max(.34,front);
      pose(x,-49-d*4,-.24,()=>{
        oval(0,2,22,15,"#66351d");oval(0,-2,21,15,satin9(-20,-6,18,7,["#ad521f","#ffd67e","#a14c16","#fed685"]));
        oval(0,-3,17,11,gradient9("#907b6a","#181823",-10,-12,6,6));
        line(-9,1,-2,-12,5,"#fffae072");line(-4,3,3,-10,1.4,"#fffae08a");
      });
    }
  }
  if(dark&&front>-.55){
    path("M-72 5 Q-50 -53 -9 -85 Q-2 -91 8 -88 Q57 -55 73 6 Q41 -35 0 -58 Q-45 -32 -72 5Z",satin9(-71,0,71,-17,["#201937","#463b6e","#302b50","#1c1834"]),null);
    path("M0 -58 L-4 -86 Q-6 -72 0 -58",null,"#160f3040",1.5);
  }
  const hero=spec.name===leads9[0];
  if(hero){
    path("M-60 0 A60 60 0 1 0 60 0",null,"#121427",2.2);
    path("M-57 3 Q-52 42 -14 55 Q-55 46 -57 3Z","#ffab534d",null);
    pose(0,-7,0,()=>cap11(front,side));
  }
  if(front<-.48)return;
  const signature=dark&&m==="serious"?"focused":m;
  const [tilt,aperture,curve,asym=0,look=0,opening=0]=expressions9[signature]||expressions9.serious;
  const frozen=act.idle==="still"||act.idle==="hold frame";
  const phase=(t+spec.id*1.41)%4.7;
  const blink=a==="sleep"||a==="laugh"?1:frozen?0:Math.max(0,1-Math.abs(phase-2.35)/.095);
  c.save();c.beginPath();c.arc(0,0,59,0,2*PI);c.clip();
  for(const d of [-1,1]){
    const longitude=yaw+d*.34, visibility=cos(longitude);
    if(visibility<-.09)continue;
    const x=55*sin(longitude),y=2;
    const h=(20*aperture-d*asym*.36)*(1-blink);
    pose(x,y,0,()=>{
      c.scale(Math.max(.32,Math.sqrt(Math.max(0,visibility))),1);
      if(h<2)path("M-12 1 Q0 -6 12 1",null,white,3);
      else{
        if(hero){
          oval(0,0,16.5,h+1.7,"#151122");
          for(const k of [-1,1])line(d*15+k*3,h+1,d*13+k*3,h+5,2,"#ff8865");
        }
        c.save();c.beginPath();c.ellipse(0,0,15,h,0,0,2*PI);c.clip();
        rect(-16,-26,32,52,0,gradient9("#c79d7f","#fff2d9",0,-24,0,1));
        const px=act.target?.x??(side*6-d*3);
        const py=act.target?.y??look;
        if(hero){
          const r=opening>9?.72:1;
          pose(px,py,0,()=>{
            c.scale(r,r);
            oval(0,0,7,10,"#100e20");
            oval(0,3,5,6,"#068596");
            oval(0,-1,5.2,7,"#161128");
            dot(-2,-5,2.4,"#fff");
            dot(3,4,1.1,"#ccffff");
          });
        }else oval(px,py,5.3,8.6,"#1d121a");
        if(tilt>3)shape([-18,-26,18,-26,18,-h+4-d*tilt,-18,-h+4+d*tilt],face,null);
        c.restore();
      }
      pose(0,(hero?-21:-23)-asym*d*.73+(tilt>3?5:0),-d*tilt*.046,()=>path(tilt>4||asym>=6&&d<0?"M-15 2 L14 0":"M-13 3 Q0 -7 13 2",null,white,3));
    });
  }
  if(front>-.1)pose(49*side,24,0,()=>{
    c.scale(.58+.42*Math.max(0,front),1);
    const h=act.open??({A:0,B:2,C:6,D:10,E:7,F:4,G:3,H:6}[v]??opening);
    const w=["E","F"].includes(v)?5:opening&&!act.open?8:12;
    if(h>1){
      if(hero)oval(0,0,w+2,h+2,"#110d21");
      oval(0,0,w,h,"#fff3d9");
      if(h>4)oval(0,1,w*.84,h*.78,"#522332");
      if(h>5||v==="G")oval(0,h*.56,w*.55,h*.3,"#ff8c89");
    }else path("M-10 0 Q0 "+(v==="A"?0:curve)+" 10 -1",null,white,3);
  });
  c.restore();
}
// Each sleeve is shaded in bone-local space. Cuffs travel with the wrist.
const fabrics9=[
  ["#bf6300","#f6a000","#ffcf05","#ffe354","#cb6800"],
  ["#04373d","#086260","#148e88","#37aca2","#033c40"],
  ["#100c21","#241d3e","#372d54","#4e436f","#17132b"],
  ["#880924","#d51420","#f62424","#ff503a","#ae0c20"]
];
function satin9(x,y,X,Y,colors){
  const g=c.createLinearGradient(x,y,X,Y);
  colors.forEach((col,i)=>g.addColorStop(i/(colors.length-1),col));
  return g;
}
function volume9(x,y,r,highlight,mid,shade){
  const g=c.createRadialGradient(x,y,1,x*.28,y*.28,r);
  g.addColorStop(0,highlight);g.addColorStop(.52,mid);g.addColorStop(1,shade);return g;
}
function limb9(x,y,X,Y,width,palette){
  const len=Math.hypot(X-x,Y-y)||1;
  const dx=(Y-y)*width/(2*len),dy=(x-X)*width/(2*len);
  line(x,y,X,Y,width,satin9(x-dx,y-dy,x+dx,y+dy,palette));
}
function sleeve9(spec,sx,sy,ex,ey,x,y){
  const i=rigNames.indexOf(spec.name),pal=fabrics9[i],scout=i===1;
  limb9(sx,sy,ex,ey,scout?23:28,pal);
  pose(ex,ey,0,()=>dot(0,0,scout?12:14,volume9(-3,-4,16,pal[3],pal[2],pal[1])));
  const len=Math.hypot(x-ex,y-ey);
  pose(ex,ey,Math.atan2(y-ey,x-ex),()=>{
    const end=scout?len*.32:Math.max(0,len-10);
    if(scout)limb9(end,0,len,0,14,["#1d1521","#493940","#241b28"]);
    const silk=satin9(0,-14,0,14,pal);
    const sleeve=new Path2D();
    sleeve.moveTo(-4,-13);sleeve.bezierCurveTo(end*.4,-12,end*.72,-16,end,-11);
    sleeve.lineTo(end,11);sleeve.bezierCurveTo(end*.7,16,end*.4,11,-4,13);sleeve.closePath();
    c.fillStyle=silk;c.fill(sleeve);
    path("M0 -10 Q9 -6 13 2 Q7 -5 0 -5Z","#17052230",null);
    rect(end-5,-13,8,26,4,silk);
    rect(end+1,-10,scout?6:10,20,3,satin9(0,-11,0,11,[pal[0],pal[2],pal[1],pal[0]]));
    line(end+1,-8,end+1,8,1,"#39102c52");
  });
}
function body9(spec,t,swing,act){
  const i=rigNames.indexOf(spec.name),dark=i===2,scout=i===1;
  const yaw=act.yaw||0,f=cos(yaw),s=sin(yaw),p=fabrics9[i];
  const col=satin9(-40,-30,41,-24,p), trim=satin9(-35,0,36,0,[p[0],p[2],p[1],p[0]]);
  rect(-34,-8,68,16,5,trim);
  path("M-34 -78 Q-21 -101 0 -86 Q28 -100 34 -76 Q30 -40 41 -19 Q46 -11 33 -3 Q-2 2 -34 -3 Q-44 -7 -39 -23 Q-31 -52 -34 -78Z",col,null);
  path("M-38 -10 Q-12 -3 29 -10 Q14 -3 -32 -4Z","#230a2528",null);
  if(!scout){
    path("M-31 -60 Q-61 -99 -29 -102 L0 -90 L33 -103 Q61 -96 33 -59 Q31 -87 0 -73 Q-28 -86 -31 -60Z",satin9(0,-102,0,-62,[p[3],p[2],p[0],p[2]]),null);
    if(f>0)path("M-26 -91 L0 -73 L25 -91Z","#211925",null);
  }
  if(i===0||i===3){
    path("M-35 -44 Q-37 -24 -20 -19 L-34 -23 L-25 -13 Q-45 -16 -35 -44Z","#b856004a",null);
    path("M35 -38 Q22 -16 10 -17 L34 -24Z","#fffb9870",null);
    for(let k=-28;k<=28;k+=5)line(k,-2,k,5,1,"#963b003a");
  }
  if(f>0)pose(24*s,0,0,()=>{
    c.scale(Math.max(.22,f),1);
    if(scout){
      path("M-13 -90 L13 -90 L17 -5 L-15 -5Z",gradient9("#c28b60","#ffebc9"),null);
      for(const d of [-1,1])pose(0,0,0,()=>{
        c.scale(d,1);
        path("M0 -70 L14 -92 L28 -71 L16 -75 L12 -63Z",trim,null);
        rect(17,-59,15,21,2,p[1]);rect(16,-59,17,8,2,col);dot(24,-54,2,"#fcbe58");
        for(let k=0;k<3;k++)dot(11,-39+k*14,1.8,"#cb9252");
      });
    }else{
      path("M-17 -34 H17 L27 -12 Q0 -8 -26 -12Z",gradient9(p[1],p[0],0,-34,0,1),null);
      line(-17,-34,17,-34,1,"#35162039");
      for(const x of [-7,7]){
        const delta=-7*swing;
        dot(x,-76,2.8,p[0]);line(x,-76,x+delta,-51,4.5,"#42162238");
        line(x,-77,x+delta,-52,3.3,"#fff1dd");rect(x+delta-2,-54,4,7,1,"#eabb7d");
      }
      if(i===3){
        path("M12 -59 L19 -56 L23 -64 L27 -56 L33 -59 L29 -51 H17 Z M19 -56 L29 -51 M27 -56 L17 -51",null,paper,1.4);
        return;
      }
      shape([12,-58,20,-58,24,-65,28,-58,35,-58,31,-52,16,-52],dark?"#c91b39":"#07757e",null);
      if(i===3){
        path("M12 -59 L19 -56 L23 -64 L27 -56 L33 -59 L29 -51 H17 Z M19 -56 L29 -51 M27 -56 L17 -51",null,paper,1.4);
        return;
      }
      shape([12,-58,24,-59,31,-52],dark?"#ff4251":"#22b1b3",null);
      shape([20,-58,24,-65,24,-57],dark?"#a3132d":"#085463",null);
    }
  });
  if(scout){
    limb9(25,-85,-36,-9,10,["#4f2418","#ad7743","#633316"]);
    pose(-35,-7,.25+.18*swing,()=>{
      rect(-26,-10,51,41,6,"#572819");rect(-24,-12,46,40,5,gradient9("#bc7f48","#75401e",0,-12,0,28));
      path("M-25 -11 Q-5 -17 22 -11 L21 6 Q4 17 -24 6Z",gradient9("#c3834e","#8f4922",0,-10,0,11),null);
      rect(-6,4,10,15,2,"#663216");dot(-1,9,3,"#ffcc79");
    });
  }
}
function shoe9(spec){
  const scout=spec.name===leads9[1],dark=spec.name===leads9[2];
  const upper=scout?["#2c1d23","#664033","#37232a"]:["#c8a483","#fff8ed","#e0bda1"];
  const sole=spec.name==="Arya"?["#ad1520","#ff4736","#ae1222"]:scout?["#bb8651","#ffe7bc","#bb8959"]:dark?["#700d27","#e62a46","#921026"]:["#065357","#10a3a1","#09585b"];
  path("M-16 -3 L-16 -24 Q-5 -32 7 -26 L14 -17 Q31 -15 29 -3Z",satin9(-16,-15,25,-10,upper),null);
  rect(-17,-6,47,7,3,satin9(-17,0,30,0,sole));
  if(spec.name==="Arya")path("M-15 -18 L1 -11 L11 -17 L15 -14 L2 -7 H-15Z","#dd1825",null);
  line(-12,-23,-5,-16,4,scout?"#a6693d":"#fffcf7");
  for(let i=0;i<3;i++)line(-4+i*3,-21+i*4,6+i*3,-22+i*4,2.4,scout?"#fbe8c5":"#cba684");
  path("M9 -7 Q12 -20 23 -15 Q30 -13 29 -6Z",gradient9("#fff8e9","#e5c4a2",12,-17,17,-6),null);
}
function hand9(spec,d,a,t,u,angle,shadow,key){
  const adjust=digit=>(key?.[(d===1?"right":"left")+digit]||0)/100;
  const dark=spec.name===leads9[2],scout=spec.name===leads9[1],color=spec.p[0];
  const watch=dark?"#e61834":"#168b95";
  if(!scout&&d===1){
    rect(-14,-13,11,26,3,watch);dot(-9,0,11,dark?"#840e31":"#075563");dot(-9,0,9,watch);
    dot(-9,0,8,volume9(-11,-3,18,dark?"#ff5447":"#45bfbe",watch,dark?"#640821":"#054054"));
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
