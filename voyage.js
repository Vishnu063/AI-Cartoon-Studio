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
