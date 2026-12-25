/* Exercise the registered submit listener and pass the actual payload to Python. */
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
let accept=false,reviews=[];
let Panel, current, submitted=[],scrolled=[];
class Form {
  constructor(){this.listeners={};this.fields=new URLSearchParams();}
  querySelector(){return this.alert??={hidden:true};}
  addEventListener(event,cb){this.listeners[event]=cb;}
}
class HTMLElement {
  constructor(){this.isConnected=true;}
  attachShadow(){this.shadowRoot={
    set innerHTML(html){this.html=html;current=new Form();current.mounted=html.includes('id="create-pin"');},
    get innerHTML(){return this.html;},
    querySelector:s=>s==="#create-pin"&&current?.mounted?current:[".notice",".secret"].includes(s)?{scrollIntoView:()=>scrolled.push(s)}:null,
    querySelectorAll:()=>[]
  };}
}
const context={HTMLElement,customElements:{get:()=>null,define:(name,cls)=>Panel=cls},
  document:{hidden:false},window:{confirm:text=>{reviews.push(text);return accept;}},setTimeout:()=>1,clearTimeout:()=>{},
  FormData:class extends URLSearchParams{constructor(form){super(form.fields);}}};
vm.runInNewContext(fs.readFileSync(__dirname+"/../custom_components/digital_pinpad/panel.js","utf8"),context);
(async()=>{
 const panel=new Panel();
 const state={enabled:true,url:"https://door.example.test:8787",timezone:"Europe/Vienna",max_days:30,
   default_opener:"lock.front",openers:[{id:"lock.front",name:"Door"},{id:"cover.garage",name:"Garage"},{id:"button.gate",name:"Gate"}],activity:[],guests:[]};
 panel._hass={user:{is_admin:true},locale:{language:"de"},callWS:async msg=>{
   if(msg.action==="get")return state;
   submitted.push(msg);
   return {pin:msg.pin||"987654"};
 }};
 await panel._load();
 panel._action("new");
 assert.equal(panel.draft.uses,0);
 const original=current;
 current.fields=new URLSearchParams("guest_display_name=Anna&guest_access_code=001234&days=0&uses=0");
 current.listeners.input();
 current.listeners.submit({preventDefault(){}});
 assert.equal(current,original);
 assert.equal(current.alert.hidden,false);
 assert.equal(current.fields.get("guest_access_code"),"001234");
 current.fields.append("openers","lock.front");
 current.fields.append("restrict","on");
 current.listeners.submit({preventDefault(){}});
 assert.equal(current,original);
 assert.equal(submitted.length,0);
 panel._render();
 assert.ok(!panel.shadowRoot.innerHTML.includes("001234"));
 current.fields=new URLSearchParams("guest_display_name=Anna&guest_access_code=&days=0&uses=0&openers=lock.front");
 current.listeners.submit({preventDefault(){}});
 assert.equal(submitted.length,0,"Do not silently replace a lost manual PIN");
 assert.equal(reviews.length,0);
 assert.match(panel.shadowRoot.innerHTML,/id="create-pin" autocomplete="off"/);
 assert.match(panel.shadowRoot.innerHTML,/name="guest_display_name" autocomplete="off"/);
 assert.match(panel.shadowRoot.innerHTML,/name="guest_access_code"[^>]+autocomplete="new-password"/);
 const canceled=current;
 current.fields=new URLSearchParams("guest_display_name=Judy&guest_access_code=001234&openers=lock.front&openers=button.gate&days=0&uses=0&name=Wrong&pin=123456");
 current.listeners.submit({preventDefault(){}});
 assert.equal(current,canceled);
 assert.equal(submitted.length,0);
 assert.equal(reviews.length,1);
 assert.match(reviews[0],/Judy/);
 assert.match(reviews[0],/Door, Gate/);
 assert.doesNotMatch(reviews[0],/Garage|001234|123456|Wrong/);
 assert.equal(current.fields.get("guest_access_code"),"001234");
 accept=true;
 panel._hass.locale.language="en";
 for(const fields of ["guest_display_name=Anna&guest_access_code=001234&days=0&uses=0&openers=lock.front&openers=cover.garage&openers=button.gate&notify_usage=on&starts=",
   "guest_display_name=Max&guest_access_code=&days=7&uses=2&openers=lock.front&openers=cover.garage&restrict=on&weekday=1&start=08:00&end=15:00&greet=on&starts=2099-12-01T10:00"]){
   if(!panel.modal)panel._action("new");
   current.fields=new URLSearchParams(fields);
   current.listeners.input();
   current.listeners.submit({preventDefault(){}});
   await new Promise(resolve=>setImmediate(resolve));
   assert.ok(panel.secret, panel.error);
   assert.equal(panel.draft.uses,0);
   panel._action("hide");
 }
 assert.equal(submitted.length,2);
 assert.equal(reviews.length,3);
 assert.match(reviews[1],/Door, Garage, Gate/);
 assert.match(reviews[2],/Generated automatically/);
 assert.equal(submitted[0].name,"Anna");
 assert.equal(submitted[0].pin,"001234");
 panel._hass.locale.language="de";
 assert.deepEqual(scrolled,[".secret",".secret"]);
 assert.ok(!("schedule" in submitted[0])&&!("starts" in submitted[0]));
 state.guests.push({id:"guest1",name:"Existing",paused:true,openers:["lock.front"],expires:null});
 panel._hass.callWS=async()=>{throw {code:"duplicate_pin",message:"This PIN already belongs to a saved guest. [guest1]"};};
 panel._action("new");
 const rejected=current;
 current.fields=new URLSearchParams("guest_display_name=Anna&guest_access_code=001234&days=0&uses=0&openers=lock.front");
 current.listeners.submit({preventDefault(){}});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(current,rejected);
 assert.equal(current.inert,false);
 assert.equal(current.alert.hidden,false);
 assert.match(current.alert.textContent,/Existing/);
 assert.equal(current.fields.get("guest_access_code"),"001234");
 assert.ok(!current.alert.textContent.includes("001234"));
 assert.match(panel.error,/bereits vergeben/);
 assert.ok(!panel.shadowRoot.innerHTML.includes("001234"));
 process.stdout.write(JSON.stringify(submitted));
})().catch(e=>{console.error(e);process.exit(1)});
