const vm=require("node:vm"), fs=require("node:fs"), assert=require("node:assert/strict");
const now=1800000000000;
const elements=Object.fromEntries(["heading","demo","value","arrow","unit","status","graph"].map(id=>[id,{textContent:"",hidden:false,getBoundingClientRect:()=>({width:200,height:45}),getContext:()=>({scale(){},beginPath(){},moveTo(){},lineTo(){},stroke(){},fillText(){}})}]));
const handlers={};
const phonebox={lang:"fr",options:{source:"glucobox.live",unit:"mgdl",showGraph:true},on:(name,fn)=>handlers[name]=fn};
let clock=now, timer;
vm.runInNewContext(fs.readFileSync("phonebox/glucobox/glucose.js","utf8"),{
  phonebox,document:{getElementById:id=>elements[id]},window:{devicePixelRatio:1},
  Date:{now:()=>clock},setInterval:fn=>timer=fn
});
function push(key,demo,timestamp=now){
  const latest={mgdl:126,trend:"Flat",timestamp};
  handlers.push({[key]:{data:{schema:1,demo,status:"ok",latest,history:[{mgdl:120,timestamp:timestamp-300000},latest],delta:6}}});
}
assert.equal(elements.value.textContent,"—");
push("glucobox.live",false);
assert.equal(elements.value.textContent,"126");
assert.equal(elements.arrow.textContent,"→");
phonebox.options.unit="mmol";handlers.options();
assert.equal(elements.value.textContent,"7.0");
clock=now+13*60000;timer();
assert.equal(elements.value.textContent,"—");
assert.equal(elements.graph.hidden,true);
clock=now;
push("glucobox.demo",true);
assert.equal(elements.value.textContent,"—");
phonebox.options.source="glucobox.demo";handlers.options();
assert.equal(elements.demo.hidden,false);
assert.equal(elements.value.textContent,"7.0");
push("glucobox.demo",false);
assert.equal(elements.value.textContent,"—");
phonebox.lang="en";handlers.lang();
assert.equal(elements.heading.textContent,"Glucose");
console.log("Widget tests passed: unit, stale, demo isolation, localization");
