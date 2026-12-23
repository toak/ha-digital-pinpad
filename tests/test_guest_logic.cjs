/* Dependency-free guest UI interaction test with mock DOM and HTTP responses. */
const assert=require("node:assert/strict");
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
class Element {
  constructor(){this.listeners={};this.children=[];this.value="";this.textContent="";this.disabled=false;this.hidden=false;}
  addEventListener(type,fn){this.listeners[type]=fn;}
  replaceChildren(){this.children=[];}
  append(child){this.children.push(child);}
  querySelectorAll(){return this.children;}
}
const elements=Object.fromEntries(["#pin","#open","#bell","#status","#pin-form","#opener-selection","#opener-buttons","#instruction","#keypad","#back-to-pin"].map(id=>[id,new Element()]));
const calls=[],timers=[];
const doc=new Element();doc.querySelector=id=>elements[id];doc.createElement=()=>new Element();
const context={document:doc,window:new Element(),setTimeout:fn=>{timers.push(fn);return timers.length;},clearTimeout:()=>{},
  fetch:async (url,options)=>{
    const payload=JSON.parse(options.body);calls.push({url,payload});
    if(url==="/api/check")return {json:async()=>({ok:true,token:"A".repeat(43),expires_in:60,openers:[{id:"lock.front",name:"Haustüre"},{id:"cover.garage",name:"<Garage>"}]})};
    if(url==="/api/open")return {json:async()=>({ok:true,message:"Öffner ausgelöst.",openers:payload.opener==="lock.front"?[{id:"cover.garage",name:"<Garage>"}]:[]})};
    return {json:async()=>({ok:true,message:"Klingel ausgelöst."})};
  }};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../custom_components/digital_pinpad/web/app.js"),"utf8"),context);
(async()=>{
  const pin=elements["#pin"], buttons=elements["#opener-buttons"], form=elements["#pin-form"];
  pin.value="012345";await form.listeners.submit({preventDefault(){}});
  assert.equal(calls.length,1);assert.equal(calls[0].url,"/api/check");
  assert.equal(pin.value,"");assert.equal(form.hidden,true);
  assert.deepEqual(buttons.children.map(b=>b.textContent),["Haustüre","<Garage>"]);
  await buttons.children[0].listeners.click();
  assert.equal(calls[1].payload.opener,"lock.front");assert.equal(calls[1].payload.token,"A".repeat(43));
  assert.deepEqual(buttons.children.map(b=>b.textContent),["<Garage>"]);
  await buttons.children[0].listeners.click();
  assert.equal(calls[2].payload.opener,"cover.garage");assert.equal(form.hidden,false);
  pin.value="012345";await form.listeners.submit({preventDefault(){}});
  timers.at(-1)();assert.equal(form.hidden,false);assert.equal(buttons.children.length,0);
  await elements["#bell"].listeners.click();assert.equal(calls.at(-1).url,"/api/ring");
  console.log("Guest UI logic smoke test passed.");
})().catch(e=>{console.error(e);process.exit(1);});
