// Run from the repository root with node tests/motion17.js
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
class Matrix {
  constructor(a=1,b=0,c=0,d=1,e=0,f=0){Object.assign(this,{a,b,c,d,e,f});}
  translate(x,y){const {a,b,c,d,e,f}=this;return new Matrix(a,b,c,d,e+x*a+y*c,f+x*b+y*d);}
  rotate(theta){
    const {a,b,c,d,e,f}=this,s=Math.sin(theta*Math.PI/180),k=Math.cos(theta*Math.PI/180);
    return new Matrix(a*k+c*s,b*k+d*s,c*k-a*s,d*k-b*s,e,f);
  }
  transformPoint({x,y}){return {x:this.a*x+this.c*y+this.e,y:this.b*x+this.d*y+this.f};}
}
const code=["image15.js","rig16.js","motion17.js"].map(p=>fs.readFileSync(p,"utf8")).join("\n");
vm.runInNewContext(code+`
const lead=cleanRig16({asset:"A",x:40}),partner=cleanRig16({asset:"A",role:"partner",flip:true,x:90});
const d=cleanImageScene15({rigs:[lead],action16:"waves then runs",duration:4});
imageAssets15.set("A",{});
rigParts16=(_,r)=>{
  const p=Object.fromEntries(Object.entries(r.points).map(([k,[x,y]])=>[k,[x*400,y*1000]]));
  p.root=[180,660];
  return {w:400,h:1000,p,bones:rigBoneDefs16.map(([name,a,b,parent])=>({name,parent,from:p[a]}))};
};
assert.equal(state17(lead,d,0).x,state17(lead,d,.49).x);
assert.equal(state17(lead,d,1).x-state17(lead,d,0).x,22);
assert.equal(state17({...lead,flip:true},d,1).x,29);
assert.equal(state17({...lead,flip:true,travel:10},d,1).x,45);
for(const a of rigActions16){
  d.action16=a;
  for(let i=0;i<=60;i++){
    const q=actor17(lead,d,i/60,i/15,1280,720);
    const feet=["L","R"].map(k=>q.point("foot"+k,"ankle"+k)[1]);
    assert.ok(feet.every(Number.isFinite));
    if(a!=="jump"&&a!=="flying kick"&&a!=="fight")assert.ok(Math.abs(Math.max(...feet)-(q.sy-82*q.sc))<1,a+" at "+i+" "+feet);
  }
}
d.duration=10;
for(const action of ["jump","flying kick"]){
  d.action16=action;
  const airborne=Array.from({length:300},(_,i)=>actor17(lead,d,i/300,i/30,1280,720).pose.lift>0).filter(Boolean);
  assert.ok(airborne.length>=15&&airborne.length<=20);
}
const row=[[0,0],[2,0],[0,1],[2,1],[0,2],[2,2]];
assert.ok(validTrack20([row,row]));
assert.ok(!validTrack20([row,[]]));
const tracked=cleanRig16({...lead,capture:[row,row],action:"talk"});
const q=actor17(tracked,d,.5,5,1280,720);
assert.ok(Math.abs(q.point("foreR","wristR")[0]-q.point("armR","shoulderR")[0])<.01);
d.duration=4;
d.action16="jump then kick";
const solo=contacts17(d,1280,720);
assert.equal(solo[0].u,.75);
d.rigs.push(partner);
assert.equal(contacts17(d,1280,720).length,0);
partner.x=solo[0].x*100/1280;
assert.equal(contacts17(d,1280,720).length,1);
assert.equal(audioShot17({imageScene:d}).hitTimes17[0],.75);
assert.equal(imageCamera15({camera:"impact"},.5,2,false).z,1.04);
d.action16="flying kick";d.partner16="block";assert.ok(stage17(d,1280,720));assert.equal(contacts17(d,1280,720)[0].u,.5);
const strike=contacts17(d,1280,720)[0];
const struck=actor17(partner,d,.525,2.1,1280,720,strike);
assert.ok(struck.pose.flinch>0);assert.ok(!actor17(partner,d,.45,1.8,1280,720,strike).pose.flinch);
assert.equal(rigCamera16("duel")[0],"duel");
const side=cleanRig16({...lead,profile:"B",profilePoints:rigPoints16,expression:"acting"});
assert.equal(side.profile,"B");assert.equal(side.expression,"acting");assert.deepEqual(side.profilePoints.eyeL,rigPoints16.eyeL);
console.log("Motion, grounding, mirrored travel, hit and miss checks passed");
`,{assert,DOMMatrix:Matrix,cv:{width:1280,height:720},console});
