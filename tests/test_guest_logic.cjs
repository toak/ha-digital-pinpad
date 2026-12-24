/* Dependency-free guest UI interaction test with mock DOM and HTTP responses. */
const assert=require("node:assert/strict");
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
class Element {
  constructor(){this.listeners={};this.children=[];this.value="";this.textContent="";this.disabled=false;this.hidden=false;}
  addEventListener(type,fn){this.listeners[type]=fn;}
  replaceChildren(){this.children=[];}
  append(...children){this.children.push(...children);}
  querySelectorAll(){return this.children.flatMap(c=>c.children.slice(2));}
}
const elements=Object.fromEntries(["#greeting","#pin","#open","#bell","#status","#pin-form","#opener-selection","#opener-buttons","#instruction","#keypad","#back-to-pin","#language"].map(id=>[id,new Element()]));
const calls=[],timers=new Map();let sequence=0;
const doc=new Element();doc.querySelector=id=>elements[id];doc.createElement=()=>new Element();
let opened=0,garageState="closed";
const rows=()=>[{id:"lock.front",name:"Haustüre",state:opened?"unlocked":"locked",can_open:opened===0},{id:"cover.garage",name:"<Garage>",state:garageState,can_open:opened<2}];
const context={document:doc,window:new Element(),setTimeout:(fn,delay)=>{timers.set(++sequence,{fn,delay});return sequence;},clearTimeout:id=>timers.delete(id),
  fetch:async (url,options)=>{
    const payload=JSON.parse(options.body);calls.push({url,payload});
    if(url==="/api/check"){opened=0;garageState="closed";return {json:async()=>({ok:true,token:"A".repeat(43),greeting:"Alex",expires_in:60,openers:rows()})};}
    if(url==="/api/open"){opened++;if(opened===2)garageState="opening";return {json:async()=>({ok:true,code:"dispatched",status_expires_in:60,openers:rows()})};}
    if(url==="/api/status")return {json:async()=>({ok:true,openers:rows()})};
    return {json:async()=>({ok:true,code:"bell_ok"})};
  }};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../custom_components/digital_pinpad/web/app.js"),"utf8"),context);
(async()=>{
  const pin=elements["#pin"], buttons=elements["#opener-buttons"], form=elements["#pin-form"];
  pin.value="012345";await form.listeners.submit({preventDefault(){}});
  assert.equal(calls.length,1);assert.equal(calls[0].url,"/api/check");
  assert.equal(elements["#greeting"].textContent,"Willkommen, Alex!");
  assert.equal(pin.value,"");assert.equal(form.hidden,true);
  assert.deepEqual(buttons.children.map(b=>b.children[0].textContent),["Haustüre","<Garage>"]);
  await buttons.children[0].children[2].listeners.click();
  assert.equal(calls[1].payload.opener,"lock.front");assert.equal(calls[1].payload.token,"A".repeat(43));
  assert.equal(buttons.children[0].children[2].disabled,true);
  await buttons.children[1].children[2].listeners.click();
  assert.equal(calls[2].payload.opener,"cover.garage");assert.equal(form.hidden,true);
  assert.equal(buttons.children[1].children[1].textContent,"Öffnet gerade …");
  assert.equal(buttons.children[1].children[2].disabled,true);
  garageState="open";
  await [...timers.values()].find(x=>x.delay===2000).fn();
  assert.equal(calls.at(-1).url,"/api/status");
  assert.equal(buttons.children[1].children[1].textContent,"Offen");
  elements["#language"].value="en";elements["#language"].listeners.change();
  assert.equal(buttons.children[1].children[1].textContent,"Open");
  [...timers.values()].find(x=>x.delay===60000).fn();
  assert.equal(form.hidden,false);assert.equal(buttons.children.length,0);
  assert.equal(elements["#greeting"].textContent,"");
  await elements["#bell"].listeners.click();assert.equal(calls.at(-1).url,"/api/ring");
  console.log("Guest UI logic smoke test passed.");
})().catch(e=>{console.error(e);process.exit(1);});
