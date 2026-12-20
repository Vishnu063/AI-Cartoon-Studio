function ocean(t){
 rect(-500,-400,2300,1500,0,grad(0,470,"#09132e","#304379","#ff9579"))
 halo(967,144,205,"#ffa679");dot(967,144,62,"#fff3d0")
 for(let j=0;j<33;j++)oval(rand(j)*1730-210-t*6,32+rand(j+23)*161,95+rand(j+8)*135,24+rand(j+82)*41,"#141f44ab")
 rect(-500,368,2300,650,0,grad(368,370,"#17668a","#071532"))
 for(let i=0;i<170;i++){
 let x=rand(i)*1660-140,y=371+rand(i+11)*382+4*sin(3*t+i)
 line(x+12*sin(t+i),y,x+17+rand(i)*98,y,2+i%4,Math.abs(x-913)<95?"#ffd99a77":"#5dc7df44")}
}
function sea(t,on){
 for(let l=0;l<3;l++){
 let p=[-150,780]
 for(let x=-150;x<1440;x+=9)p.push(x,462+72*l+(16+4*l)*sin(x*.013+4*t+l)+6*sin(x*.032+t*6))
 p.push(1450,790);shape(p,["#15486cb8","#0b3658cb","#0b203e"][l],null)
 for(let i=1;i<155;i++)if(sin(i*.117+4*t+l-1.95)<-.53)line(p[2*i],p[2*i+1],p[2*i+2],p[2*i+3],3,"#8df5f596")
 }
}
function boat(x,y,t,z){
 pose(x,y,.066*sin(3*t),()=>{
 c.scale(z,z)
 path("M-155 -39 L20 -39 L55 -61 L175 -68 L130 12 Q105 36 50 35 L-100 35Z","#ee553a",N,6)
 line(-137,-19,148,-30,9,W);rect(-106,-108,122,65,6,W);rect(-116,-116,143,13,4,N)
 for(let i=0;i<4;i++)rect(-99+28*i,-97,21,28,2,"#112949")
 line(-61,-116,-61,-178,7,N);line(-89,-153,-27,-153,5,N)
 halo(-61,-178,31,"#ff5645");dot(-61,-178,6,R)
 halo(142,-72,58,"#ffcd66");dot(142,-72,9,W)
 for(let i=0;i<24;i++)dot(-122-((i*71+160*t)%150),18-22*rand(i),4+5*rand(i+1),"#a3f9ff88")
 })
}
function storm(t){
 for(let i=0;i<205;i++){
 const x=(rand(i)*1680+16800-396*t)%1680-150,y=(rand(i+66)*810+t*931)%810-40
 line(x,y,x-8,y+18,i%3?1:2,"#cbeaff44")}
}
function coast(t,on,pulse=1,reply=0){
 ocean(t)
 let x=157+450*ease(t/4)
 if(on){
 let k=ease(t/3);x=590-372*k
 pose(0,0,0,()=>{c.translate(1270,0);c.scale(-1,1);boat(1270-x,439+22*sin(t*3),t,1-.38*k)})
 }else boat(x,437+13*sin(t*3),t,1.1)
 sea(t,on)
 for(let i=0;i<6;i++){let x=810+105*i,y=383+106*rand(i)
 shape([x-94,648,x-30,y+47,x,y,x+33,y+31,x+112,679],"#0c1831",N,4)
 shape([x-30,y+47,x,y,x+5,y+32,x-65,587],on?"#db9766":"#344364",null)}
 shape([1042,544,1095,221,1181,221,1238,544],W,N,6)
 shape([1076,319,1197,275,1207,336,1065,384],"#d44345",null)
 rect(1070,203,135,23,4,N);rect(1090,120,93,85,5,on?"#fff8aa":"#202d42")
 shape([1068,122,1137,69,1204,122],"#d14246")
 if(reply) {c.save();c.globalAlpha=reply;halo(x-110,390,132,G);dot(x-110,390,15,W);c.restore()}
 if(on){c.save();c.globalAlpha=pulse;let y=439+110*sin(t*2);shape([1135,143,-100,y-152,-100,y+176,1135,186],"#ffe48b62",null);halo(1136,164,169,"#ffd762");dot(1136,164,29,W);c.restore()}
}
function deck(t){
 ocean(t);for(let i=0;i<18;i++)line(i*92,337,i*92,500,9,N)
 line(-70,337,1500,337,14,N);floor(498)
}

function voyageSet(place,t,u){
 if(place==="deck") return deck(t)
 if(place==="reef"||place==="beacon"){
   coast(t+3,place==="beacon",.5, Math.pow(sin(2*PI*u),6))
   floor(493)
   if(place==="reef") storm(t)
   return
 }
 ocean(t)
 if(place==="cabin"){
   for(let x=0;x<=1280;x+=320)line(x-32,0,x+37,340,26,N)
   rect(0,0,1280,67,0,N)
   rect(0,313,1280,203,0,"#314260")
   for(let x=70;x<1280;x+=285){
     rect(x,337,256,132,16,N)
     for(let j=0;j<18;j++) rect(x+14+j*13,435-22*sin(t*4+j),7,24+22*sin(t*4+j),3,M)
     for(let j=0;j<4;j++)dot(x+28+j*29,368,7,j===0?R:G)
   }
   floor(496)
 }else{
   sea(t)
   oval(650,690,1100,229,grad(460,240,"#ffde94","#c58667"))
   for(let x of [90,1120,1210])pose(x,501,0,()=>{
     c.scale(x===1210?.62:1,x===1210?.62:1)
     path("M-30 10 Q30 -172 0 -320 L23 -320 Q64 -180 19 10Z","#714340")
     for(let d of [-1,1])for(let j=0;j<3;j++)pose(12,-311,d*(j*.53-.64)+.06*sin(t+j),()=>{
       c.scale(d,1);path("M0 0 Q131 -114 222 65 Q143 5 119 11 L122 -7 L111 10 Q71 -9 0 0Z",j===1?"#008a76":"#0e5558")
     })
   })
 }
}
function compassDial(t){
 dot(0,0,24,N);dot(0,0,21,G);dot(0,0,17,N)
 for(let i=0;i<12;i++)pose(0,0,i*PI/6,()=>line(0,-12,0,-16,1,W))
 pose(0,0,.88+1.7*sin(6*t)*Math.exp(-1.4*t),()=>{
   shape([-4,0,0,-15,4,0],R,null);shape([-4,0,0,15,4,0],W,null)
 })
 dot(0,0,2,M)
}
function voyageInsert(prop,t,u,tall){
 if(prop==="light"||prop==="ship"){
   pose(tall?(prop==="light"?-440:400-450*ease(t/4)):0,0,0,()=>coast(t,prop==="light",Math.pow(sin(2*PI*u),4)))
   if(prop==="ship")storm(t)
   return
 }
 rect(0,0,1280,720,0,grad(0,720,"#183254","#06122a"))
 for(let i=0;i<1280;i+=48)line(i,0,i,720,1,"#96eeee27")
 for(let j=0;j<720;j+=48)line(0,j,1280,j,1,"#96eeee27")
 if(prop==="needle")return pose(640,330,0,()=>{c.scale(tall?7:10,tall?7:10);compassDial(t)})
 pose(640,350,0,()=>{
   if(tall)c.scale(.36,.36)
   for(let j=0;j<5;j++)ring(0,0,56*(j+1),"#66ffe13d",2)
   line(0,0,280*cos(t*2),280*sin(t*2),3,M)
   for(let i=0;i<8;i++)dot(220+i*22,-72+46*sin(i),18+i,R)
   type("REEF",293,-157,26,W)
   type("HARBOR",346,212,26,M)
   for(let i=0;i<44*u;i++)dot(-430+i*18,i<22?-85:-85+(i-22)*12,5,i<22?G:M)
   halo(-430, -85,51,G);dot(-430,-85,10,W)
 })
}

// A stable description determines terrain and landmark placement across cuts.
function worldSet(description,t,u,track) {
  const has = re => re.test(description);
  const dark = has(/night|moon|stars/), warm = has(/sunset|dusk|dawn/);
  const snow = has(/snow|arctic|ice|winter/), sand = has(/desert|dune|mars/);
  const city = has(/city|town|street|skyline/), woods = has(/forest|pine|jungle/);
  const seed = Array.from(description).reduce((n,x)=>(31*n+x.charCodeAt(0))%65521,1);
  const r = i => rand(i+seed);
  const drift = track ? 240*u : 0;
  rect(-500,-400,2300,1500,0,grad(-80,550,...(dark?["#071432","#39467e","#df95a5"]:warm?["#5a438e","#ff9776","#ffdf93"]:["#328bce","#99e0ef","#fff2c9"])));
  if(dark)for(let i=0;i<130;i++)dot(r(i)*1500-100,r(i+350)*335,1+r(i+250),W);
  halo(968,148,165,G);dot(968,148,56,dark?W:"#fff0ac");
  for(let layer=0;layer<3;layer++){
    const col=(dark?["#434377","#302f59","#1b2443"]:snow?["#afc9eb","#7b9abf","#43698c"]:sand?["#f0b068","#d3774d","#a54a3a"]:["#85abb9","#4d8499","#265b70"])[layer];
    for(let i=0;i<16;i++){
      const x=i*145-285-drift*(.14+.21*layer);
      const y=130+layer*92+r(i+layer*37)*132;
      if(city){
        rect(x,y,150,600,4,col);
        for(let j=0;j<40;j++)if(r(i*43+j)>.32)rect(x+12+j%5*28,y+18+Math.floor(j/5)*27,13,14,2,dark?G:"#cee4ed88");
      }else{
        shape([x-260,560,x-76,y+85,x,y,x+90,y+72,x+270,560],col,null);
        shape([x,y,x+90,y+72,x+160,220+y,x+14,y+68],dark?"#131e4266":"#fff9e233",null);
        if(snow)shape([x-51,y+57,x,y,x+70,y+56,x+12,y+36,x-8,y+49],W,null);
      }
    }
  }
  if(has(/lake|river|ocean/)){
    rect(-300,397,1900,120,0,grad(397,120,"#54bec7","#164377"));
    for(let i=0;i<96;i++){const x=r(i)*1520-150+sin(t+i)*11,y=399+r(i+223)*99;line(x,y,x+32,y,2,"#fff3c595")}
  }
  if(woods)for(let i=0;i<28;i++){
    const x=i*76-300-drift*.8, y=208+r(i)*175;
    line(x,y,x,510,14,"#343348");
    for(let j=0;j<3;j++)shape([x,y+38*j,x-48-9*j,y+115+j*43,x+48+9*j,y+115+j*43],dark?"#111f38":"#12535a",null);
  }
  if(has(/tower|antenna/)){
    for(let d of [-1,1])line(291,99,291+d*51,515,10,N);
    for(let i=0;i<9;i++)line(291-i*5,105+i*43,296+i*5,148+i*43,5,N);
    halo(291,96,32+12*sin(t*5),R);dot(291,96,7,R);
  }
  rect(-400,498,2100,530,0,grad(498,260,...(snow?["#f3fcff","#91afce"]:sand?["#ffcc79","#bc633e"]:city?["#74789a","#373751"]:["#70aa75","#275668"])));
  for(let i=0;i<110;i++)oval(r(i)*1900-300,507+r(i+100)*220,3+r(i+200)*23,2,"#16265030");
  if(dark)rect(-400,490,2100,600,0,"#11163970");
  if(has(/house/))nightHouse(t,u);
  if(has(/bus stop|bus shelter/)){
    // Lit glass panels, route marker, shelter and wet pavement.
    rect(-380,486,2100,320,0,grad(486,245,"#536482","#151d38"));
    for(let i=0;i<105;i++){
      const x=r(i)*1520-100,y=492+r(i+10)*235;
      oval(x,y,6+r(i+50)*65,1.5,i%4?"#97e2ff40":"#ffc57080");
    }
    rect(232,125,815,368,4,"#17314ba3");
    for(const x of [224,411,861,1036]){
      rect(x,113,21,390,3,"#131c38");
      rect(x+2,114,4,381,1,"#77aabd");
    }
    rect(174,87,934,48,9,"#121c34");
    rect(178,90,925,8,4,"#4c91a6");
    rect(220,124,828,7,3,"#ffebaf");
    for(let i=0;i<4;i++)halo(313+i*212,130,150,"#ffcf82");
    rect(264,189,124,182,4,"#e2ede3");
    rect(264,189,124,38,3,"#da5637");
    type("N 17",326,209,23,W);
    line(291,247,291,350,4,"#297888");
    for(let j=0;j<5;j++){dot(291,248+j*24,6,"#153650");rect(305,246+j*24,55-j*4,5,1,"#52747c");}
    rect(884,181,135,100,5,"#10152c");
    type("NEXT BUS",951,206,16,"#ffbd59");
    type("00:01",951,247,31,"#ffbd59");
    for(const x of [303,969])rect(x,414,16,84,3,"#182036");
    rect(273,401,742,19,5,"#263657");
    rect(273,401,742,5,2,"#92bfd0");
  }
  if(has(/rain|storm/))storm(t);
  if(snow)for(let i=0;i<120;i++)dot(r(i)*1700-180+30*sin(t+i),(r(i+185)*820+t*68)%820-30,1+i%3,W);
}

// One object in shared pelvis space. Both wrists contact it during the middle hold.
function transfer(u,reverse) {
  const give=ease((u-.1)/.34), take=ease((u-.56)/.34);
  const x=42*(give+take-1)*(reverse?-1:1), y=-159-23*(give-take);
  return {x,y,grip(lead){
    const giver=lead!==reverse, f=giver?1-take:give;
    const side=lead?1:-1;
    return {x:60*(1-f)+(109+side*x-20)*f, y:-125*(1-f)+(y+5)*f};
  }};
}

// Custom art is decoded locally once per location and stays out of audio requests.
const worldArt = new Map();
async function decodeWorld(src) {
  if (typeof src !== "string" || !/^data:image\/(jpeg|webp);base64,/.test(src) || src.length>8000000)
    throw Error("Invalid location image.");
  const image = new Image();
  image.src=src;
  await image.decode();
  return image;
}
function drawWorld(s,t,u,track) {
  const image=worldArt.get(s.setting);
  if (!image && s.setting==="entry hall")return hallInterior(t);
  if (!image) return worldSet(s.setting || "forest",t,u,track);
  const scale=Math.max(1280/image.width,720/image.height)*1.02;
  const w=image.width*scale,h=image.height*scale;
  c.drawImage(image,(1280-w)/2,(720-h)/2,w,h);
}

function nightHouse(t,u){
  // Exterior facade and porch in front of the distant skyline.
  rect(722,185,580,322,4,"#433952");
  for(let i=0;i<15;i++)rect(722,202+20*i,580,3,0,"#2b283e");
  shape([654,208,962,28,1376,208],"#1b1936",N,6);
  shape([720,186,968,51,1283,186],"#644055",null);
  for(const x of [758,1092]){
    rect(x,267,118,122,4,"#241d35");
    for(let j=0;j<4;j++)rect(x+8+53*(j%2),275+55*Math.floor(j/2),48,50,2,"#ffcb83");
    halo(x+52,325,94,"#ffc165");
  }
  rect(901,232,157,270,3,"#171629");rect(915,244,127,252,2,"#a94e39");
  rect(930,263,96,84,5,"#fbcf94");dot(1024,386,7,G);
  for(let i=0;i<3;i++)rect(887-i*12,483+i*11,184+i*24,12,2,i%2?"#5b5062":"#827082");
  rect(-420,515,2150,400,0,grad(515,180,"#38384d","#11172c"));
  for(let i=0;i<90;i++)oval(964+310*(rand(i)-.5)+5*sin(t+i),520+i*2,10+rand(i+75)*48,1,"#ffcb8035");
  // Passing headlights and road spray.
  const x=-380+2050*u;
  rect(x-240,427,227,66,16,"#27253e");
  rect(x-200,402,136,49,18,"#363b59");
  for(const d of [-196,-62])dot(x+d,488,23,N);
  dot(x-20,455,9,W);halo(x-20,455,80,"#fff0ac");
}
function hallInterior(t){
  rect(-500,-400,2300,1500,0,grad(0,520,"#1d2243","#554563"));
  for(let i=-4;i<18;i++)rect(i*94,0,3,509,1,"#ffffff0a");
  rect(-410,476,2200,32,0,"#231f39");
  rect(-410,506,2200,470,0,grad(506,280,"#9e695c","#342539"));
  for(let i=-8;i<=8;i++)line(640+i*86,506,640+i*164,820,2,"#20172e60");
  oval(641,562,379,66,"#683851");oval(641,562,354,57,"#a0525d");
  rect(133,105,265,302,6,"#141a35");
  for(let j=0;j<4;j++)rect(145+j%2*126,117+141*Math.floor(j/2),115,136,2,"#354773");
  for(let i=0;i<42;i++){
    const y=122+(rand(i)*260+t*72)%260,x=154+rand(i+41)*217;
    line(x,y,x-2,y+10,2,"#cedeec66");
  }
  rect(928,331,240,182,6,"#301f36");
  for(let i=0;i<3;i++){rect(937,342+54*i,222,45,3,"#814851");dot(1048,365+54*i,5,G);}
  line(1039,224,1039,329,10,G);
  shape([984,171,1094,171,1120,259,958,259],"#ffd283",null);
  halo(1039,245,229,"#ffaf5a");
}
