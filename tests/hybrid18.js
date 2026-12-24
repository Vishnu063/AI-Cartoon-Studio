const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const source={text:"Hello",imageScene:{background:"bg",rigs:[{asset:"max"}],layers:[{}],requiresRig16:true}};
const context={scenes:[source],index:0,structuredClone,checkpoint(){},scheduleDraft(){},reset(){},message(){},crypto:require("node:crypto")};
vm.runInNewContext(fs.readFileSync("image15.js","utf8")+`
decodeAsset15=async a=>a;
storeAssets15=()=>{};
addMotion15({frames:[],duration:3,fps:30},"clip",true);
`,context).then(()=>{
  assert.equal(context.scenes.length,2);
  assert.equal(source.imageScene.rigs.length,1);
  const alt=context.scenes[1];
  assert.equal(alt.imageScene.rigs.length+alt.imageScene.layers.length,0);
  assert.equal(alt.text,source.text);
  assert.notEqual(alt.imageScene.background,"bg");
});
