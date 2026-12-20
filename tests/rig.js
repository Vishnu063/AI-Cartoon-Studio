const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ctx={ease:x=>{x=Math.min(1,Math.max(0,x));return x*x*(3-2*x)},sin:Math.sin,PI:Math.PI};
vm.runInNewContext(fs.readFileSync('motion.js','utf8'),ctx);
for(let i=0;i<=100;i++){
  const p=ctx.jumpPose(i/100);
  assert(p.feet<=0 && p.lift>=-87 && p.lift<=15);
  const j=ctx.joint(0,0,i*2,40,60,1);
  assert(Math.abs(Math.hypot(j.x,j.y)-60)<1e-6);
}
assert.equal(ctx.jumpPose(.5).feet,-106);
assert.equal(ctx.blendPose([2],[4],.5)[0],3);
for(const k of ['cup','hammer','book','phone'])for(let i=0;i<=100;i++){
  const a=ctx.tablePose('pick up '+k,'none',i/100);
  const b=ctx.tablePose('put down '+k,'none',1-i/100);
  assert(Math.abs(a.x-b.x)+Math.abs(a.y-b.y)<1e-6);
  if(i>=50)assert(Math.abs(a.handX-a.x)+Math.abs(a.handY-a.y)<1e-6);
}
const keys=ctx.cleanKeys([{role:'lead',at:1,x:600},{role:'lead',at:0,x:0}]);
assert.equal(ctx.poseAt(keys,'lead',.5).x,210);
assert.equal(ctx.poseAt(keys,'other',.5),null);
for(let i=0;i<=100;i++){
  const phase=i/100, foot=ctx.runningFoot(phase,196);
  if(i<=34)assert(Math.abs(foot.x+phase*196-33.32)<1e-6 && foot.up===0);
  assert(foot.up>=0 && foot.up<80);
  for(const side of [-1,1]){
    const arm=ctx.runningArm(side,phase);
    assert(Math.abs(Math.hypot(arm.x-arm.ex,arm.y-arm.ey)-48)<1e-6);
  }
}
assert(Math.abs(ctx.runningFoot(1,196).x-ctx.runningFoot(0,196).x)<1e-6);
